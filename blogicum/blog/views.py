from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from django.core.paginator import Paginator
from django.db.models import Count
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm, UserChangeForm
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.urls import reverse_lazy
from django.views.generic import CreateView

from .models import Post, Category, Comment
from .forms import PostForm, CommentForm

User = get_user_model()

def get_posts_queryset():
    """Вспомогательная функция: возвращает QuerySet постов с оптимизацией, аннотацией и сортировкой."""
    return Post.objects.select_related(
        'category', 'author', 'location'
    ).annotate(
        comment_count=Count('comments')
    ).order_by('-pub_date')

def get_published_posts(queryset):
    """Вспомогательная функция: фильтрует только опубликованные посты."""
    return queryset.filter(
        is_published=True,
        pub_date__lte=timezone.now(),
        category__is_published=True
    )

def get_page_obj(queryset, request, per_page=10):
    """Вспомогательная функция для пагинации."""
    paginator = Paginator(queryset, per_page)
    page_number = request.GET.get('page')
    return paginator.get_page(page_number)

def index(request):
    posts = get_published_posts(get_posts_queryset())
    return render(request, 'blog/index.html', {'page_obj': get_page_obj(posts, request)})

def post_detail(request, post_id):
    post = get_object_or_404(get_posts_queryset(), pk=post_id)
    
    if not post.is_published and request.user != post.author:
        raise Http404("Пост не опубликован или не найден.")
        
    comments = post.comments.select_related('author').order_by('created_at')
    form = CommentForm()
    
    return render(request, 'blog/detail.html', {
        'post': post,
        'comments': comments,
        'form': form
    })

def category_posts(request, category_slug):
    category = get_object_or_404(Category, slug=category_slug, is_published=True)
    posts = get_published_posts(get_posts_queryset().filter(category=category))
    return render(request, 'blog/category.html', {
        'category': category, 
        'page_obj': get_page_obj(posts, request)
    })

def profile(request, username):
    user_profile = get_object_or_404(User, username=username)
    is_author = request.user == user_profile
    
    posts = get_posts_queryset().filter(author=user_profile)
    if not is_author:
        posts = get_published_posts(posts)
        
    return render(request, 'blog/profile.html', {
        'profile': user_profile, 
        'page_obj': get_page_obj(posts, request)
    })

@login_required
def edit_profile(request):
    template = 'blog/user.html'
    if request.method == 'POST':
        form = UserChangeForm(request.POST, instance=request.user)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            return redirect('blog:profile', username=user.username)
    else:
        form = UserChangeForm(instance=request.user)
    return render(request, template, {'form': form})


class UserRegistrationView(CreateView):
    form_class = UserCreationForm
    success_url = reverse_lazy('blog:index')
    template_name = 'registration/registration_form.html'

@login_required
def create_post(request):
    form = PostForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        form.save_m2m()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': form, 'action': 'create'})


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', post_id=post_id)
    form = PostForm(request.POST or None, request.FILES or None, instance=post)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=post.pk)
    return render(request, 'blog/create.html', {'form': form, 'action': 'edit'})


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {
        'form': PostForm(instance=post), 'action': 'delete'
    })


@login_required
def create_comment(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    form = CommentForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        comment = form.save(commit=False)
        comment.author = request.user
        comment.post = post
        comment.save()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {
        'form': form, 'action': 'create', 'comment': form.instance
    })


@login_required
def edit_comment(request, post_id, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id)
    if request.user != comment.author:
        return redirect('blog:post_detail', post_id=post_id)
    form = CommentForm(request.POST or None, instance=comment)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id=comment.post_id)
    return render(request, 'blog/comment.html', {
        'form': form, 'action': 'edit', 'comment': comment
    })


@login_required
def delete_comment(request, post_id, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id)
    if request.user != comment.author:
        return redirect('blog:post_detail', post_id=post_id)
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id=post_id)
    return render(request, 'blog/comment.html', {
        'form': CommentForm(instance=comment), 'action': 'delete',
        'comment': comment
    })
